import random
from fractions import Fraction
from itertools import combinations

import pytest

from simbolicalab.nucleo import Contador, Garantia

from simbolicalab.rs import evaluar, tamano
from simbolicalab.tecnicas.mochila import mochila_dp
from simbolicalab.tecnicas import seleccion_hacia_adelante
from simbolicalab.tecnicas.variantes_mochila import mochila_golosa_por_valor
from simbolicalab.tecnicas.seleccion_con_presupuesto import (biblioteca_armonica, contraejemplo_no_ortogonal, datos_armonicos,
                                                              defecto_de_ortogonalidad, error_real, error_vacio, es_ortogonal,
                                                              ganancias, resolver_con_mochila, seleccion_exacta_por_fuerza_bruta)

LIB = biblioteca_armonica(24, 4)                                          
COLS, PESOS = [t.columna for t in LIB], [t.costo for t in LIB]


def datos(semilla):
    rng = random.Random(semilla)
    return list(datos_armonicos(24, rng.uniform(-1, 1), {k: rng.uniform(-2, 2) for k in (1, 2, 3, 4)},
                                {k: rng.uniform(-2, 2) for k in (1, 3, 4)}, 0.05, semilla).ys)



def test_los_armonicos_son_ortogonales_y_sus_pesos_son_los_tamanos():
    assert PESOS == [1, 2, 2, 4, 4, 4, 4, 4, 4]
    assert defecto_de_ortogonalidad(COLS) < 1e-12 and es_ortogonal(COLS)
    for t in LIB:
        assert tamano(t.expr) == t.costo
    xs = [2 * 3.141592653589793 * j / 24 for j in range(24)]
    for t in LIB:
        assert all(abs(evaluar(t.expr, {"x": x}) - c) < 1e-12 for x, c in zip(xs, t.columna))


@pytest.mark.parametrize("malo", [(3, 1), (24, 0), (24, 12), (8, 4)])
def test_biblioteca_armonica_exige_k_menor_que_n_sobre_2(malo):
    with pytest.raises(ValueError):
        biblioteca_armonica(*malo)


def test_datos_armonicos_son_reproducibles_y_sin_ruido_siguen_la_formula():
    a, b = datos_armonicos(16, 1.0, {1: 2.0}, {2: 0.5}, 0.3, 7), datos_armonicos(16, 1.0, {1: 2.0}, {2: 0.5}, 0.3, 7)
    assert a.ys == b.ys != datos_armonicos(16, 1.0, {1: 2.0}, {2: 0.5}, 0.3, 8).ys
    limpio = datos_armonicos(16, 1.0, {1: 2.0}, {2: 0.5})
    import math
    assert all(abs(y - (1.0 + 2.0 * math.sin(x) + 0.5 * math.cos(2 * x))) < 1e-12 for x, y in zip(limpio.xs, limpio.ys))



def test_la_ortogonalidad_se_detecta():
    rng = random.Random(0)
    al_azar = [[rng.gauss(0, 1) for _ in range(20)] for _ in range(4)]
    assert not es_ortogonal(al_azar) and 0 < defecto_de_ortogonalidad(al_azar) < 1
    assert defecto_de_ortogonalidad([al_azar[0], [2 * a for a in al_azar[0]]]) == pytest.approx(1.0)
    assert es_ortogonal([[1, 0, 0], [0, 1, 0], [0, 0, 0]]) and es_ortogonal([]) and es_ortogonal([[1.0, 2.0]])   


def test_la_ganancia_individual_es_exacta_sobre_cualquier_biblioteca():
    rng = random.Random(1)
    cols = [[rng.gauss(0, 1) for _ in range(30)] for _ in range(6)] + [[0.0] * 30]
    y = [rng.gauss(0, 1) for _ in range(30)]
    for v, j in zip(ganancias(cols, y), range(6)):
        assert v == pytest.approx(error_vacio(y) - error_real(cols, [j], y), rel=1e-9)
    assert ganancias(cols, y)[6] == 0.0


def test_con_columnas_ortogonales_el_error_es_el_vacio_menos_las_ganancias():
    for semilla in range(3):
        y = datos(semilla)
        v, e0 = ganancias(COLS, y), error_vacio(y)
        for r in range(0, 5):
            for S in combinations(range(len(COLS)), r):
                assert abs(error_real(COLS, S, y) - (e0 - sum(v[j] for j in S))) <= 1e-9 * e0



@pytest.mark.parametrize("metodo", ["dp", "bb"])
def test_dp_y_bb_dan_el_optimo_de_minimos_cuadrados_bajo_presupuesto(metodo):
    for semilla in range(4):
        y = datos(semilla)
        for W in (1, 3, 6, 10, 15, 21, 40):
            r = resolver_con_mochila(COLS, y, PESOS, W, metodo)
            _, e_opt = seleccion_exacta_por_fuerza_bruta(COLS, y, PESOS, W)
            assert r.peso <= W and r.predicho_coincide and r.garantia is Garantia.EXACTO and r.razon == 1.0
            assert r.error == pytest.approx(e_opt, rel=1e-9, abs=1e-9 * error_vacio(y))


def test_fptas_y_golosa_cumplen_sus_razones_sobre_la_varianza_explicada():
    eps = Fraction(1, 4)
    for semilla in range(4):
        y = datos(semilla)
        for W in (3, 6, 10, 15, 21):
            opt = mochila_dp(PESOS, ganancias(COLS, y), W).valor
            f = resolver_con_mochila(COLS, y, PESOS, W, "fptas", eps)
            g = resolver_con_mochila(COLS, y, PESOS, W, "golosa")
            assert f.valor >= (1 - float(eps)) * opt - 1e-12 and f.garantia is Garantia.APROXIMACION and f.razon == pytest.approx(4 / 3)
            assert g.valor >= opt / 2 - 1e-12 and g.garantia is Garantia.APROXIMACION and g.razon == 2.0
            assert f.predicho_coincide and g.predicho_coincide


def test_con_pesos_iguales_la_mochila_es_el_goloso_de_los_matroides():
    for semilla in range(4):
        y = datos(semilla)
        for k in range(1, 6):
            r = resolver_con_mochila(COLS, y, [1] * len(COLS), k, "dp")
            assert set(r.indices) == set(seleccion_hacia_adelante(COLS, y, k).indices)


def test_un_goloso_por_valor_pierde_bajo_presupuesto_y_la_mochila_exacta_no():
    pierde = 0
    for semilla in range(60):
        y = datos(semilla)
        v = ganancias(COLS, y)
        for W in (5, 9, 13):
            opt, goloso = mochila_dp(PESOS, v, W), mochila_golosa_por_valor(PESOS, v, W)
            assert opt.valor >= goloso.valor - 1e-12
            assert error_real(COLS, opt.objetos, y) <= error_real(COLS, goloso.objetos, y) + 1e-9
            pierde += goloso.valor < opt.valor * (1 - 1e-9)
    assert pierde > 0


def test_la_operaciones_son_las_del_contador_y_los_argumentos_se_validan():
    y = datos(0)
    c = Contador()
    r = resolver_con_mochila(COLS, y, PESOS, 10, "dp", contador=c)
    assert r.operaciones == c.total > 0
    with pytest.raises(ValueError):
        resolver_con_mochila(COLS, y, PESOS, 10, "otro")
    with pytest.raises(ValueError):
        resolver_con_mochila(COLS, y, PESOS, 10, "fptas")
    with pytest.raises(ValueError):
        resolver_con_mochila(COLS, y, PESOS[:-1], 10)


def test_con_columnas_no_ortogonales_la_mochila_resuelve_otro_problema():
    cols, y, pesos, W = contraejemplo_no_ortogonal()
    assert not es_ortogonal(cols) and defecto_de_ortogonalidad(cols) > 0.99
    with pytest.raises(ValueError, match="ortogonales"):
        resolver_con_mochila(cols, y, pesos, W)
    r = resolver_con_mochila(cols, y, pesos, W, exigir_ortogonal=False)
    mejor, e_mejor = seleccion_exacta_por_fuerza_bruta(cols, y, pesos, W)
    assert r.indices == (0, 1) and mejor == (0, 2)             
    assert r.error_predicho < 0 < r.error and not r.predicho_coincide    
    assert e_mejor < 1e-20 and r.error > 0.1                             
    assert r.garantia is Garantia.SIN_GARANTIA and r.razon is None