import math
from fractions import Fraction
import random

import pytest

from simbolicalab.nucleo import Contador
from simbolicalab.tecnicas.mochila import (fptas_mochila, fuerza_bruta_mochila, mochila_bb, mochila_dp, mochila_golosa, mochila_valores)
from simbolicalab.tecnicas.variantes_mochila import (fptas_paso_fijo, fptas_sin_filtro, mochila_bb_sin_ordenar,
                                                     mochila_golosa_por_valor, mochila_golosa_sin_objeto_solo)


def instancia(rng, n, maxp=20, maxv=20, reales=False):
    p = [rng.randint(1, maxp) for _ in range(n)]
    v = [rng.uniform(0, maxv) if reales else rng.randint(0, maxv) for _ in range(n)]
    return p, v, max(1, sum(p) // 2)


def es_factible(r, p, W):
    return sum(p[i] for i in r.objetos) <= W and r.peso == sum(p[i] for i in r.objetos) and list(r.objetos) == sorted(set(r.objetos))



@pytest.mark.parametrize("malo", [([1, 2], [1], 5), ([0], [1], 5), ([1.5], [1], 5), ([-2], [1], 5), ([1], [-1], 5),
                                  ([1], [math.nan], 5), ([1], [math.inf], 5), ([1], [1], -1), ([1], [1], 2.5)])
def test_entradas_invalidas(malo):
    for f in (mochila_dp, mochila_bb, mochila_golosa, fuerza_bruta_mochila):
        with pytest.raises(ValueError):
            f(*malo)
    with pytest.raises(ValueError):
        fptas_mochila(*malo, Fraction(1, 2))


@pytest.mark.parametrize("f", [mochila_dp, mochila_bb, mochila_golosa, lambda p, v, W: fptas_mochila(p, v, W, Fraction(1, 4))])
def test_casos_borde(f):
    assert f([], [], 10).valor == 0 and f([], [], 10).objetos == ()          
    assert f([3, 4], [5, 6], 0).objetos == ()                         
    assert f([9, 8], [5, 6], 7).objetos == ()                        
    assert f([2, 3], [0, 0], 10).valor == 0                             
    r = f([2, 3], [5, 6], 5)
    assert r.valor == 11 and r.objetos == (0, 1) and r.peso == 5             



def test_dp_coincide_con_la_fuerza_bruta_con_valores_enteros_y_reales():
    rng = random.Random(0)
    for _ in range(400):
        p, v, W = instancia(rng, rng.randint(0, 9), reales=rng.random() < 0.5)
        r = mochila_dp(p, v, W)
        assert es_factible(r, p, W) and r.valor == pytest.approx(sum(v[i] for i in r.objetos))
        assert r.valor == pytest.approx(fuerza_bruta_mochila(p, v, W), rel=1e-12, abs=1e-12)


def test_el_costo_del_dp_es_n_por_capacidad_mas_uno():
    c = Contador()
    mochila_dp([2, 3, 4, 5], [3, 4, 5, 6], 20, c)
    assert c.total == 4 * 21


def test_la_tabla_por_valores_coincide_con_la_fuerza_bruta():
    rng = random.Random(1)
    for _ in range(400):
        p, v, W = instancia(rng, rng.randint(1, 8))
        mejor, sel = mochila_valores(p, v, W)
        assert mejor == fuerza_bruta_mochila(p, v, W) == sum(v[i] for i in sel) and sum(p[i] for i in sel) <= W


def test_el_branch_and_bound_coincide_con_el_dp_y_poda():
    rng = random.Random(2)
    for _ in range(300):
        p, v, W = instancia(rng, rng.randint(1, 10), reales=rng.random() < 0.5)
        con, sin = mochila_bb(p, v, W), mochila_bb(p, v, W, podar=False)
        assert es_factible(con, p, W) and con.valor == pytest.approx(mochila_dp(p, v, W).valor, rel=1e-12, abs=1e-12)
        assert sin.valor == pytest.approx(con.valor, rel=1e-12, abs=1e-12) and con.nodos <= sin.nodos



@pytest.mark.parametrize("eps", [Fraction(1, 2), Fraction(1, 4), Fraction(1, 10)])
def test_el_fptas_garantiza_valor_al_menos_uno_menos_eps_por_el_optimo(eps):
    rng = random.Random(3)
    for _ in range(300):
        p, v, W = instancia(rng, rng.randint(1, 9), maxp=30, maxv=100)
        r = fptas_mochila(p, v, W, eps)
        opt = fuerza_bruta_mochila(p, v, W)
        assert es_factible(r, p, W) and Fraction(r.valor) >= (1 - eps) * opt and r.valor <= opt


def test_el_fptas_con_valores_reales_y_eps_como_float():
    rng = random.Random(4)
    for _ in range(150):
        p, v, W = instancia(rng, rng.randint(1, 9), maxp=30, maxv=100, reales=True)
        r = fptas_mochila(p, v, W, 0.25)
        assert es_factible(r, p, W) and r.valor >= 0.75 * fuerza_bruta_mochila(p, v, W) * (1 - 1e-12)


@pytest.mark.parametrize("eps", [0, 1, 1.5, -0.1, Fraction(0), Fraction(3, 2)])
def test_el_fptas_exige_eps_entre_0_y_1(eps):
    with pytest.raises(ValueError):
        fptas_mochila([1], [1], 5, eps)


def test_el_fptas_tira_los_que_no_caben_antes_de_medir_n_y_vmax():
    p, v = [11] + [1] * 10, [1000] + [40] * 10
    assert fuerza_bruta_mochila(p, v, 10) == 400 == fptas_mochila(p, v, 10, Fraction(1, 2)).valor
    assert fptas_mochila([11, 12], [5, 6], 10, Fraction(1, 2)).objetos == ()


def test_el_costo_del_fptas_es_n_por_la_suma_de_valores_redondeados_y_crece_como_uno_sobre_eps():
    rng = random.Random(2)
    p, v, W = [rng.randint(1, 30) for _ in range(20)], [rng.uniform(1, 100) for _ in range(20)], 150
    costos = []
    for eps in (Fraction(1, 2), Fraction(1, 4), Fraction(1, 8), Fraction(1, 16)):
        c = Contador()
        fptas_mochila(p, v, W, eps, c)
        n, vmax = len(p), max(Fraction(x) for x in v)
        suma = sum(int(Fraction(n) * Fraction(x) // (eps * vmax)) for x in v)
        assert c.total == n * (suma + 1) and suma <= n * n / eps              
        costos.append(c.total)
    assert all(1.9 < b / a < 2.1 for a, b in zip(costos, costos[1:]))    


def test_con_pesos_chicos_gana_la_tabla_por_pesos_y_con_pesos_enormes_gana_el_fptas():
    rng = random.Random(5)
    p, v = [rng.randint(1, 4) for _ in range(10)], [rng.uniform(1, 100) for _ in range(10)]
    cd, cf = Contador(), Contador()
    mochila_dp(p, v, 25, cd)
    fptas_mochila(p, v, 25, Fraction(1, 10), cf)
    assert cd.total == 10 * 26 and cd.total * 10 < cf.total
    p = [rng.randint(1, 5 * 10 ** 4) for _ in range(10)]
    cf = Contador()
    fptas_mochila(p, v, 10 ** 6, Fraction(1, 10), cf)
    assert cf.total * 100 < 10 * (10 ** 6 + 1)                                   



def test_la_golosa_vale_al_menos_la_mitad_del_optimo():
    rng = random.Random(6)
    for _ in range(500):
        p, v, W = instancia(rng, rng.randint(1, 10), maxp=25, maxv=50, reales=rng.random() < 0.5)
        r = mochila_golosa(p, v, W)
        assert es_factible(r, p, W) and r.valor >= fuerza_bruta_mochila(p, v, W) / 2 - 1e-12


def test_la_razon_2_es_ajustada():
    m, delta = 1000, 0.01                             
    p, v, W = [1, m, m], [1 + delta, m, m], 2 * m
    r, opt = mochila_golosa(p, v, W), mochila_dp(p, v, W).valor
    assert opt == 2 * m and 1.99 < opt / r.valor < 2


def _fallos_del_fptas(f, generar, eps=Fraction(1, 2), pruebas=1500, semilla=0):
    rng, fallos = random.Random(semilla), 0
    for _ in range(pruebas):
        p, v, W = generar(rng)
        fallos += Fraction(f(p, v, W, eps).valor) < (1 - eps) * fuerza_bruta_mochila(p, v, W)
    return fallos


def _como_la_conferencia(rng):
    n = rng.randint(2, 8)
    p, v = [rng.randint(1, 20) for _ in range(n)], [rng.randint(1, 20) for _ in range(n)]
    return p, v, max(1, sum(p) // 2)


def _todos_caben(rng):
    n = rng.randint(2, 8)
    p = [rng.randint(1, 10) for _ in range(n)]
    return p, [rng.randint(1, 20) for _ in range(n)], 10 * n


def test_fptas_sin_filtro_falla_con_un_objeto_que_no_cabe_y_solo_entonces():
    p, v = [11] + [1] * 10, [1000] + [40] * 10
    assert fptas_sin_filtro(p, v, 10, Fraction(1, 2)).valor == 0 < 400
    assert _fallos_del_fptas(fptas_sin_filtro, _como_la_conferencia) > 0
    assert _fallos_del_fptas(fptas_sin_filtro, _todos_caben) == 0                  
    assert _fallos_del_fptas(fptas_mochila, _como_la_conferencia) == 0 == _fallos_del_fptas(fptas_mochila, _todos_caben)


def test_el_branch_and_bound_sin_ordenar_pierde_el_optimo_y_las_baterias_comodas_no_lo_ven():
    assert mochila_bb_sin_ordenar([5, 5, 1], [2, 1, 8], 5).valor == 2 < mochila_bb([5, 5, 1], [2, 1, 8], 5).valor == 8
    rng = random.Random(7)
    malas = lambda: [(lambda p: (p, [rng.randint(1, 20) for _ in p], max(1, sum(p) // 2)))([rng.randint(1, 15) for _ in range(rng.randint(2, 8))]) for _ in range(500)]
    assert sum(mochila_bb_sin_ordenar(*i).valor != mochila_dp(*i).valor for i in malas()) > 0
    comodas = []
    for _ in range(300):                                                          
        p = sorted((rng.randint(1, 15) for _ in range(rng.randint(2, 8))), reverse=True)
        comodas += [(p, list(p), max(1, sum(p) // 2)), (p, sorted((rng.randint(1, 20) for _ in p), reverse=True), max(1, sum(p) // 2)),
                    (p, [rng.randint(1, 20) for _ in p], sum(p))]
    assert all(mochila_bb_sin_ordenar(*i).valor == mochila_dp(*i).valor for i in comodas[0::3] + comodas[2::3])


def test_fptas_con_paso_fijo_redondea_todo_a_cero_si_los_valores_son_chicos():
    p, v, W = [3, 4, 5], [10, 20, 30], 9
    assert fptas_paso_fijo(p, v, W).valor == 0 < fuerza_bruta_mochila(p, v, W) == 50
    assert fptas_mochila(p, v, W, Fraction(1, 2)).valor >= 25


def test_golosa_sin_el_objeto_solo_no_tiene_razon_acotada():
    W = 100                                                                       
    p, v = [1, W], [2, W]
    assert mochila_golosa_sin_objeto_solo(p, v, W).valor == 2 and fuerza_bruta_mochila(p, v, W) == W
    assert mochila_golosa(p, v, W).valor == W


def test_golosa_por_valor_no_tiene_razon_acotada_y_la_de_densidad_si():
    k, W = 50, 100                                                               
    p, v = [W] + [W // k] * k, [1.01] + [1.0] * k
    assert mochila_golosa_por_valor(p, v, W).valor == 1.01 and mochila_dp(p, v, W).valor == k
    assert mochila_golosa(p, v, W).valor >= k / 2