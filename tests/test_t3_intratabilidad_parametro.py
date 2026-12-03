import pytest

from simbolicalab.intratabilidad.parametro import (costo_medido, crecimiento_del_espacio, descomponer_costo,
                                                   perfil_parametro, tasa_asintotica)
from simbolicalab.rs.espacio import contar_por_size, costo_fuerza_bruta
from simbolicalab.rs import Gramatica


GRAMATICAS = [Gramatica(), Gramatica(variables=("x", "y"), constants=(1.0,), unarios=("sqrt", "sin"), binarios=("+", "*")),
              Gramatica(variables=("x",), constants=(), unarios=(), binarios=("+",))]


def test_el_costo_se_descompone_en_fija_mas_por_punto_por_N_sin_resto():
    for g in GRAMATICAS:
        for s in (3, 6, 9):
            for n in (1, 7, 50):
                d = descomponer_costo(g, s, n)
                assert d.total == costo_fuerza_bruta(g, s, n) == d.con_puntos(n)
                assert d.con_puntos(2 * n) - d.total == d.por_punto * n               


def test_lo_predicho_es_lo_que_cuesta_de_verdad():
    for g in (g for g in GRAMATICAS if len(g.variables) == 1):
        for s, n in [(2, 3), (4, 6), (5, 10)]:
            assert costo_medido(g, s, n) == costo_fuerza_bruta(g, s, n)


def test_medir_exige_una_sola_variable():
    with pytest.raises(ValueError):
        costo_medido(GRAMATICAS[1], 3, 5)


def test_el_espacio_crece_geometricamente_con_la_tasa_rho():
    for g in GRAMATICAS[:2]:
        rho = tasa_asintotica(g)
        filas = crecimiento_del_espacio(g, 80)
        for f in filas[29:]:                                                          
            assert abs(f.razon / rho - (1 - 1.5 / f.s)) < 0.01
        assert all(f.razon < rho for f in filas[14:])


def test_la_tasa_vale_u_mas_2_raiz_de_b_t():
    g = Gramatica()                                                                    
    assert tasa_asintotica(g) == pytest.approx(1 + 2 * 12 ** 0.5)


def test_el_costo_es_exponencial_en_s_y_lineal_en_los_datos():
    g, rho = Gramatica(), tasa_asintotica(Gramatica())
    n = 1000
    for s in (30, 40):
        assert 0.9 * rho < costo_fuerza_bruta(g, s + 1, n) / costo_fuerza_bruta(g, s, n) < 1.05 * rho
    for s in (10, 20):
        assert 1.99 < costo_fuerza_bruta(g, s, 2 * n) / costo_fuerza_bruta(g, s, n) <= 2.0


def test_acumulado_y_cuantas_son_consistentes():
    g = Gramatica()
    filas = crecimiento_del_espacio(g, 12)
    assert [f.cuantas for f in filas] == contar_por_size(g, 12)[1:]
    assert filas[-1].acumulado == sum(f.cuantas for f in filas) and filas[0].razon is None


def test_el_perfil_mide_hasta_donde_se_le_pide():
    p = perfil_parametro(Gramatica(), [3, 4, 7], [5, 20], medir_hasta=4)
    assert [(x.s, x.n_puntos) for x in p] == [(3, 5), (3, 20), (4, 5), (4, 20), (7, 5), (7, 20)]
    assert all((x.medido == x.predicho) if x.s <= 4 else x.medido is None for x in p)