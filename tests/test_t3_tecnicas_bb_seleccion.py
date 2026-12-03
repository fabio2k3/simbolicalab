import math
import random
from itertools import combinations
from math import comb

import pytest

from simbolicalab.nucleo import Contador
from simbolicalab.tecnicas.seleccion_modelo import piso_de_error
from simbolicalab.tecnicas import mejor_subconjunto, minimos_cuadrados, seleccion_hacia_adelante
from simbolicalab.tecnicas.bb_seleccion import (CotaDeRelajacion, bb_seleccion, fuerza_bruta_seleccion, perfil_de_poda)

def instancia(rng, n, m, ruido, senal=2):
    cols = [[rng.gauss(0, 1) for _ in range(n)] for _ in range(m)]
    y = [sum((j + 1) * cols[(j * 3) % m][t] for j in range(senal)) + rng.gauss(0, ruido) for t in range(n)]
    return cols, y


def escala(y):
    return sum(v * v for v in y) / len(y)


def test_la_cota_coincide_con_el_ajuste_directo_cuando_hay_menos_columnas_que_datos():
    rng = random.Random(0)
    cols, y = instancia(rng, 30, 8, 0.5)
    cota = CotaDeRelajacion(cols, y)
    for i in range(0, 9):
        for S in [(), (0,), (1, 2)]:
            if any(j >= i for j in S):
                continue
            usadas = list(S) + list(range(i, 8))
            if not usadas:
                continue
            directo = minimos_cuadrados([cols[j] for j in usadas], y)[1]
            assert abs(cota(S, i) - directo) <= 1e-9 * escala(y)


def test_con_mas_columnas_que_datos_la_cota_se_anula_y_no_poda():
    rng = random.Random(1)
    cols, y = instancia(rng, 5, 12, 1.0)
    assert CotaDeRelajacion(cols, y)([], 0) <= 1e-12 * escala(y)


def test_el_hijo_incluir_tiene_la_cota_del_padre_y_excluir_nunca_la_baja():
    rng = random.Random(2)
    for _ in range(20):
        cols, y = instancia(rng, rng.randint(8, 20), 7, 0.5)
        cota, tol = CotaDeRelajacion(cols, y), 1e-9 * escala(y)
        for i in range(7):
            for r in range(0, 3):
                for S in combinations(range(i), r):
                    assert abs(cota(S + (i,), i + 1) - cota(S, i)) <= tol      
                    assert cota(S, i) <= cota(S, i + 1) + tol          


def test_la_cota_nunca_supera_el_error_de_ninguna_completacion():
    rng = random.Random(3)
    for _ in range(40):
        n, m, k = rng.randint(5, 14), rng.randint(3, 7), rng.randint(1, 3)
        cols = [[rng.gauss(0, 1) for _ in range(n)] for _ in range(m)]
        if rng.random() < 0.5:
            cols[-1] = [a + rng.choice((1e-11, 1e-6)) * rng.gauss(0, 1) for a in cols[0]]   
        y = [rng.gauss(0, 1) for _ in range(n)]
        cota, holgura = CotaDeRelajacion(cols, y), 1e-8 * escala(y)
        for i in range(m + 1):
            for r in range(0, k + 1):
                for S in combinations(range(i), r):
                    b = cota(S, i)
                    for T in combinations(range(i, m), k - r):
                        try:
                            e = minimos_cuadrados([cols[j] for j in S + T], y)[1]
                        except ValueError:
                            continue
                        assert b <= e + holgura


def test_coincide_con_mejor_subconjunto_en_conjunto_y_error():
    rng = random.Random(4)
    for _ in range(150):
        n, m = rng.randint(6, 30), rng.randint(3, 9)
        k = rng.randint(1, min(3, m))
        cols, y = instancia(rng, n, m, rng.choice((0.05, 0.5, 2.0)))
        S0, e0 = mejor_subconjunto(cols, y, k)
        r = bb_seleccion(cols, y, k)
        assert r.indices == S0 and r.error == e0 and r.optimo_probado and r.cota_inferior == r.error
        assert r.hojas <= comb(m, k) and r.nodos >= r.hojas + r.podados


def test_el_conteo_de_operaciones_es_el_del_contador():
    rng = random.Random(5)
    cols, y = instancia(rng, 20, 8, 0.5)
    c = Contador(10 ** 9)
    c.tick(7, "previo")
    r = bb_seleccion(cols, y, 2, contador=c)
    assert r.operaciones == c.total - 7 and c.por_categoria["nodo"] == r.nodos


def test_argumentos_invalidos():
    cols, y = instancia(random.Random(6), 10, 4, 0.5)
    for k in (0, -1, 5):
        with pytest.raises(ValueError):
            bb_seleccion(cols, y, k)
    with pytest.raises(ValueError):
        bb_seleccion([c[:-1] for c in cols], y, 2)
    with pytest.raises(ValueError):
        bb_seleccion(cols, y, 2, incumbente=(0, 0))
    with pytest.raises(ValueError):
        bb_seleccion(cols, y, 2, incumbente=(0, 1, 2))


def test_con_columnas_duplicadas_gana_el_primero_como_en_la_fuerza_bruta():
    rng = random.Random(7)
    cols, y = instancia(rng, 25, 6, 0.3)
    cols = cols + [list(cols[0]), list(cols[3])]                                
    for k in (1, 2, 3):
        S0, e0 = mejor_subconjunto(cols, y, k)
        r = bb_seleccion(cols, y, k)
        assert r.indices == S0 and r.error == e0


def test_si_todos_los_subconjuntos_son_dependientes_falla_como_la_fuerza_bruta():
    c = [1.0, 2.0, 3.0, 4.0, 5.0]
    cols = [c, [2 * a for a in c], [3 * a for a in c]]
    with pytest.raises(ValueError):
        mejor_subconjunto(cols, [1.0, 0.0, 1.0, 0.0, 1.0], 2)
    with pytest.raises(ValueError):
        bb_seleccion(cols, [1.0, 0.0, 1.0, 0.0, 1.0], 2)


def test_k_igual_a_m_evalua_una_sola_hoja():
    cols, y = instancia(random.Random(8), 20, 4, 0.5)
    r = bb_seleccion(cols, y, 4)
    assert r.indices == (0, 1, 2, 3) and r.hojas == 1


def test_un_ajuste_exacto_llega_al_piso_y_poda_el_resto():
    rng = random.Random(9)
    cols = [[rng.gauss(0, 1) for _ in range(30)] for _ in range(14)]
    y = [2 * cols[3][t] - 3 * cols[9][t] for t in range(30)]
    r = bb_seleccion(cols, y, 2)
    assert r.indices == (3, 9) and r.error <= piso_de_error(y)
    assert r.hojas < comb(14, 2) // 2 and r.podados > 0


def test_el_goloso_puede_fallar_y_el_bb_no():
    rng = random.Random(10)
    a = [rng.gauss(0, 1) for _ in range(40)]
    b = [rng.gauss(0, 1) for _ in range(40)]
    y = [x + z for x, z in zip(a, b)]
    c = [x + z + 0.3 * rng.gauss(0, 1) for x, z in zip(a, b)]
    cols = [a, b, c]
    g = seleccion_hacia_adelante(cols, y, 2)
    assert g.indices[0] == 2 and g.error > 1e-3
    r = bb_seleccion(cols, y, 2)
    assert r.indices == (0, 1) and r.error <= piso_de_error(y)


def test_el_incumbente_no_cambia_el_optimo_y_uno_optimo_ahorra_trabajo():
    rng = random.Random(11)
    cols, y = instancia(rng, 40, 14, 0.5)
    base = bb_seleccion(cols, y, 3)
    for inc in [(0, 1, 2), (5, 7, 13), base.indices]:
        r = bb_seleccion(cols, y, 3, incumbente=inc)
        assert r.error == base.error
    optimo = bb_seleccion(cols, y, 3, incumbente=base.indices)
    assert optimo.hojas <= base.hojas and optimo.nodos <= base.nodos


def test_con_presupuesto_corto_devuelve_lo_hallado_y_una_cota_inferior_valida():
    rng = random.Random(12)
    cols, y = instancia(rng, 40, 14, 1.0)
    optimo = fuerza_bruta_seleccion(cols, y, 3)[1]
    total = bb_seleccion(cols, y, 3).operaciones
    inc = seleccion_hacia_adelante(cols, y, 3).indices
    previos, hubo_parcial = None, False
    for fraccion in [0.01, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 0.95, 1.5]:
        r = bb_seleccion(cols, y, 3, incumbente=inc, contador=Contador(int(total * fraccion)))
        assert r.cota_inferior <= optimo + 1e-8 * escala(y)                 
        assert r.error >= optimo - 1e-12                                        
        if r.agotado:
            hubo_parcial |= r.indices is not None and r.brecha > 0
        else:
            assert r.error == optimo and r.optimo_probado
        if previos is not None:                                               
            assert r.cota_inferior >= previos.cota_inferior - 1e-12
            assert r.error <= previos.error
        previos = r
    assert hubo_parcial and not previos.agotado


def test_el_incumbente_es_lo_que_queda_si_el_presupuesto_no_alcanza_para_mas():
    cols, y = instancia(random.Random(14), 40, 14, 0.5)
    inc = (0, 1, 2)
    esperado = minimos_cuadrados([cols[j] for j in inc], y)[1]
    r = bb_seleccion(cols, y, 3, incumbente=inc, contador=Contador(len(y) * 2 * 6 + 10))    
    assert r.agotado and r.indices == inc and r.error == esperado == r.error_inicial and r.cota_inferior == 0.0
    assert bb_seleccion(cols, y, 3).error_inicial is None


def test_sin_incumbente_y_sin_presupuesto_no_hay_solucion_pero_si_cota():
    cols, y = instancia(random.Random(13), 30, 10, 0.5)
    r = bb_seleccion(cols, y, 2, contador=Contador(5))
    assert r.agotado and r.indices is None and r.error == math.inf and 0.0 <= r.cota_inferior


def test_la_poda_gana_cuando_sobran_datos_y_la_senal_es_clara():
    cols, y = instancia(random.Random(0), 80, 22, 0.1)
    p = perfil_de_poda(cols, y, 3)
    assert p.mismo_error and p.hojas_bb < p.combinaciones // 10 and p.ahorro > 3


def test_la_cota_no_ayuda_cuando_hay_mas_columnas_que_datos():
    cols, y = instancia(random.Random(0), 10, 24, 0.5)
    p = perfil_de_poda(cols, y, 3)
    assert p.mismo_error                                                        
    assert p.podados_bb < 0.2 * p.nodos_bb and p.ahorro < 1                    