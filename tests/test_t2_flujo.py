from __future__ import annotations

import random
import pytest
from simbolicalab.web import endpoints, expresiones, nucleo_api as api 
from simbolicalab.nucleo.contador import Contador, PresupuestoAgotado
from simbolicalab.nucleo.traza import Traza
from simbolicalab.tecnicas.flujo import (corte_minimo_por_fuerza_bruta, elegir_subexpresiones, es_flujo_valido, flujo_maximo, grafo_de_subexpresiones, seleccion_por_fuerza_bruta)
 

CLRS = [(0, 1, 16), (0, 2, 13), (1, 3, 12), (2, 1, 4), (2, 4, 14), (3, 2, 9), (3, 5, 20), (4, 3, 7), (4, 5, 4)]


def _f(*textos):
    return [expresiones.parsear(t, ("x",)) for t in textos]


def _red_aleatoria(semilla):
    rng = random.Random(semilla)
    n = rng.randint(2, 8)
    aristas = []
    for _ in range(rng.randint(0, 20)):
        u, v = rng.sample(range(n), 2)
        aristas.append((u, v, rng.randint(0, 12)))
    return n, aristas


def test_red_clasica_flujo_optimo_y_corte_minimo():
    r = flujo_maximo(6, CLRS, 0, 5)
    assert r.valor == r.capacidad_corte == 23
    assert es_flujo_valido(6, CLRS, 0, 5, r.flujos)
    assert 0 in r.lado_fuente and 5 not in r.lado_fuente
    assert sum(CLRS[i][2] for i in r.corte) == 23
    assert all(r.flujos[i] == CLRS[i][2] for i in r.corte)


@pytest.mark.parametrize("semilla", range(150))
def test_redes_aleatorias_contra_fuerza_bruta(semilla):
    n, aristas = _red_aleatoria(semilla)
    r = flujo_maximo(n, aristas, 0, n - 1)
    assert r.valor == r.capacidad_corte == corte_minimo_por_fuerza_bruta(n, aristas, 0, n - 1)
    assert es_flujo_valido(n, aristas, 0, n - 1, r.flujos)


def test_usa_arcos_inversos_para_deshacer_flujo():
    # El camino más corto 0-1-4-7 toma la arista 1->4 y hay que deshacerla para llegar a 2.
    aristas = [(0, 1, 1), (0, 2, 1), (1, 4, 1), (1, 3, 1), (2, 4, 1), (4, 7, 1), (3, 5, 1), (5, 6, 1), (6, 7, 1)]
    tz = Traza()
    r = flujo_maximo(8, aristas, 0, 7, traza=tz)
    assert r.valor == 2
    sentidos = [a["sentido"] for e in tz.eventos if e.tipo == "camino" for a in e.datos["arcos"]]
    assert "inverso" in sentidos


def test_sumidero_inalcanzable_y_capacidad_infinita():
    r = flujo_maximo(3, [(0, 1, 5)], 0, 2)
    assert r.valor == 0 and r.corte == () and r.caminos == 0
    assert flujo_maximo(3, [(0, 1, None), (1, 2, 4)], 0, 2).valor == 4
    with pytest.raises(ValueError, match="no está acotado"):
        flujo_maximo(3, [(0, 1, None), (1, 2, None)], 0, 2)


@pytest.mark.parametrize("n,aristas,s,t", [
    (1, [], 0, 0), (3, [], 1, 1), (3, [], 0, 3), (3, [(0, 3, 1)], 0, 2), (3, [(0, 1, -1)], 0, 2), (3, [(0, 1, 1.5)], 0, 2),
])
def test_red_invalida(n, aristas, s, t):
    with pytest.raises(ValueError):
        flujo_maximo(n, aristas, s, t)


def test_traza_paso_a_paso():
    tz = Traza()
    r = flujo_maximo(6, CLRS, 0, 5, traza=tz)
    caminos = [e.datos for e in tz.eventos if e.tipo == "camino"]
    assert len(caminos) == r.caminos
    assert sum(c["cuello"] for c in caminos) == caminos[-1]["flujo_total"] == 23
    assert all(c["nodos"][0] == 0 and c["nodos"][-1] == 5 for c in caminos)
    assert [e.tipo for e in tz.eventos][-2:] == ["sin_camino", "corte"]
    corta = Traza(1)
    assert flujo_maximo(6, CLRS, 0, 5, traza=corta).valor == 23
    assert len(corta) == 1 and corta.truncada


def test_contador_y_presupuesto():
    c = Contador()
    flujo_maximo(6, CLRS, 0, 5, contador=c)
    assert c.total > 0 and set(c.por_categoria) == {"arco", "aumento"}
    with pytest.raises(PresupuestoAgotado):
        flujo_maximo(6, CLRS, 0, 5, contador=Contador(5))


def test_grafo_de_subexpresiones_comparte_subarboles_iguales():
    g = grafo_de_subexpresiones(_f("x * sqrt(x)", "sqrt(x) + 1", "x", "sqrt(x) * sqrt(x)"))
    assert len(g.subexpresiones) == 4
    assert g.raices[2] is None and g.por_formula[2] == ()
    comun = set(g.por_formula[0]) & set(g.por_formula[1]) & set(g.por_formula[3])
    assert len(comun) == 1
    assert len(g.por_formula[3]) == 2


def test_compartir_hace_rentable_lo_que_por_separado_no_lo_es():
    formulas = _f("x * sqrt(x)", "sqrt(x) + 1", "x * sqrt(x) + sqrt(x)", "x / (x + 1)")
    s = elegir_subexpresiones(formulas, [3, 1, 4, 1], 2)
    assert s.elegidas == (0, 2)
    assert (s.beneficio, s.costo, s.ganancia, s.costo_sin_compartir) == (7, 6, 1, 10)
    assert s.ganancia == sum([3, 1, 4, 1]) - s.flujo.valor
    for i in (0, 2):
        assert elegir_subexpresiones([formulas[i]], [[3, 1, 4, 1][i]], 2).ganancia == 0


@pytest.mark.parametrize("semilla", range(120))
def test_seleccion_aleatoria_contra_fuerza_bruta(semilla):
    rng = random.Random(semilla)
    piezas = ["x", "sqrt(x)", "x + 1", "x * x", "log(x)", "sqrt(x + 1)"]
    textos = [f"({rng.choice(piezas)}) {rng.choice('+*')} ({rng.choice(piezas)})" for _ in range(rng.randint(1, 7))]
    formulas = _f(*textos)
    beneficios = [rng.randint(0, 9) for _ in textos]
    costo = rng.randint(0, 4)
    s = elegir_subexpresiones(formulas, beneficios, costo)
    assert s.ganancia == seleccion_por_fuerza_bruta(formulas, beneficios, costo)[0]
    necesarias = {j for i in s.elegidas for j in s.grafo.por_formula[i]}
    assert necesarias == set(s.subexpresiones)


@pytest.mark.parametrize("beneficios,costo", [([1], 1), ([1, -1], 1), ([1, 1], -1)])
def test_seleccion_invalida(beneficios, costo):
    with pytest.raises(ValueError):
        elegir_subexpresiones(_f("x + 1", "x * 2"), beneficios, costo)


def test_endpoint_subexpresiones_por_defecto():
    codigo, r = api.despachar("t2_flujo", {})
    d = r["datos"]
    assert codigo == 200 and d["garantia"] == "exacto"
    assert d["flujo_maximo"] == d["corte"]["capacidad"] == 8
    assert d["seleccion"]["ganancia"] == 1 and d["fuerza_bruta"]["coincide"] and d["flujo_valido"]
    assert any(s["compartida"] for s in d["seleccion"]["subexpresiones"])
    assert sorted(d["corte"]["lado_fuente"] + d["corte"]["lado_sumidero"]) == [n["id"] for n in d["nodos"]]
    assert [a["indice"] for a in d["aristas"] if a["en_el_corte"]] == d["corte"]["aristas"]
    assert r["costo"]["operaciones"] == sum(r["costo"]["por_categoria"].values()) > 0


def test_endpoint_modo_red():
    d = api.llamar("t2_flujo", {"modo": "red"})["datos"]
    assert d["flujo_maximo"] == d["corte"]["capacidad"] == 23 and d["seleccion"] is None


def test_endpoint_traza_truncada():
    t = api.llamar("t2_flujo", {"max_eventos": 1})["datos"]["traza"]
    assert t["total"] == 1 and t["truncada"] and t["eventos"][0]["tipo"] == "camino"


@pytest.mark.parametrize("cuerpo,parametro", [
    ({"modo": "otro"}, "modo"),
    ({"formulas": []}, "formulas"),
    ({"formulas": ["x +", "x"], "beneficios": [1, 1]}, "formulas"),
    ({"formulas": ["__import__('os')"], "beneficios": [1]}, "formulas"),
    ({"beneficios": [1]}, "beneficios"),
    ({"beneficios": [1, 2, 3, -4]}, "beneficios"),
    ({"costo_operador": -1}, "costo_operador"),
    ({"variable": "z"}, "variable"),
    ({"modo": "red", "n_nodos": 61}, "n_nodos"),
    ({"modo": "red", "n_nodos": 5}, "destinos"),
    ({"modo": "red", "destinos": [1]}, "destinos"),
    ({"modo": "red", "capacidades": [1]}, "capacidades"),
    ({"modo": "red", "origenes": [9] * 9}, "origenes"),
    ({"modo": "red", "origenes": [1] * 9, "destinos": [1] * 9}, "destinos"),
    ({"modo": "red", "origen": 6}, "origen"),
    ({"modo": "red", "sumidero": 0}, "sumidero"),
    ({"presupuesto": 10_000_001}, "presupuesto"),
    ({"max_eventos": 0}, "max_eventos"),
    ({"inventado": 1}, "inventado"),
])
def test_endpoint_validacion_422_nombra_el_parametro(cuerpo, parametro):
    codigo, r = api.despachar("t2_flujo", cuerpo)
    assert codigo == 422 and r["error"]["parametro"] == parametro, r


def test_endpoint_presupuesto_agotado():
    codigo, r = api.despachar("t2_flujo", {"presupuesto": 3})
    assert codigo == 422 and r["error"]["tipo"] == "presupuesto_agotado"


@pytest.mark.parametrize("modo", ["subexpresiones", "red"])
def test_endpoint_determinista(modo):
    a, b = (api.llamar("t2_flujo", {"modo": modo}) for _ in range(2))
    assert a["datos"] == b["datos"] and a["costo"] == b["costo"]