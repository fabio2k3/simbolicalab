import random

import pytest
from simbolicalab.nucleo import Contador
from simbolicalab.costo.bits import mochila_contada
from simbolicalab.intratabilidad import (perfil_pseudopolinomial, suma_subconjuntos_dp, suma_subconjuntos_fuerza_bruta, tamano_entrada_en_bits)

def test_casos_a_mano():
    assert suma_subconjuntos_dp([3, 34, 4, 12, 5, 2], 9)      
    assert not suma_subconjuntos_dp([3, 34, 4, 12, 5, 2], 30)
    assert suma_subconjuntos_dp([], 0)                          
    assert not suma_subconjuntos_dp([], 1)
    assert suma_subconjuntos_dp([0, 5], 5)


def test_dp_coincide_con_la_fuerza_bruta_y_con_la_mochila_en_todas_las_instancias_chicas():
    rng = random.Random(1)
    for _ in range(300):
        n = rng.randint(0, 7)
        nums = [rng.randint(0, 12) for _ in range(n)]
        for t in range(0, 30):
            esperado = suma_subconjuntos_fuerza_bruta(nums, t)
            assert suma_subconjuntos_dp(nums, t) is esperado
            assert (mochila_contada(nums, nums, t, Contador()) == t) is esperado


def test_los_costos_son_los_predichos():
    c = Contador()
    suma_subconjuntos_dp([2, 3, 5], 10, c)
    assert c.total == 3 * 11
    c = Contador()
    suma_subconjuntos_fuerza_bruta([1, 2, 3], 100, c)
    assert c.total == 2 ** 3


@pytest.mark.parametrize("malo", [([-1, 2], 1), ([1.5], 1), ([1], -1), ([1], 2.5)])
def test_entradas_invalidas(malo):
    with pytest.raises(ValueError):
        suma_subconjuntos_dp(*malo)
    with pytest.raises(ValueError):
        suma_subconjuntos_fuerza_bruta(*malo)


def test_tamano_de_entrada_cuenta_bits_y_no_valores():
    assert tamano_entrada_en_bits([1, 2, 3], 7) == 1 + 2 + 2 + 3
    assert tamano_entrada_en_bits([0], 0) == 1 + 1             


def test_el_dp_es_lineal_en_el_valor_y_exponencial_en_los_bits():
    n = 6
    p = perfil_pseudopolinomial(n, [4, 5, 6, 7, 8, 9, 10], semilla=3)
    for punto in p:
        assert punto.operaciones == punto.celdas_predichas == n * (punto.objetivo + 1)
    for a, b in zip(p, p[1:]):
        assert b.bits == a.bits + 1
        assert b.operaciones == 2 * a.operaciones                  
        assert b.entrada_bits < 2 * a.entrada_bits               