import random
from itertools import combinations_with_replacement

import pytest

from simbolicalab.nucleo import Contador, tasa_de_deteccion
from simbolicalab.intratabilidad import (suma_subconjuntos_dp, suma_subconjuntos_fuerza_bruta, suma_subconjuntos_mitm,
                                         sumas_de_subconjuntos, ussp_dp, ussp_fuerza_bruta)
from simbolicalab.intratabilidad.variantes_defectuosas import mitm_sin_subconjunto_vacio




def test_las_sumas_de_subconjuntos_son_las_2_a_la_n_con_el_vacio_primero():
    s = sumas_de_subconjuntos([1, 2, 4])
    assert s[0] == 0 and sorted(s) == list(range(8))
    assert sumas_de_subconjuntos([]) == [0]


def test_mitm_coincide_con_la_fuerza_bruta_y_el_dp_en_todas_las_instancias_chicas():
    rng = random.Random(7)
    for _ in range(400):
        nums = [rng.randint(0, 15) for _ in range(rng.randint(0, 11))]
        for t in range(0, sum(nums) + 3):
            esperado = suma_subconjuntos_fuerza_bruta(nums, t)
            assert suma_subconjuntos_mitm(nums, t) is esperado
            assert suma_subconjuntos_dp(nums, t) is esperado


@pytest.mark.parametrize("nums,t,esperado", [([], 0, True), ([], 1, False), ([5], 5, True), ([5], 0, True), ([5], 4, False),
                                             ([3, 34, 4, 12, 5, 2], 9, True), ([3, 34, 4, 12, 5, 2], 30, False)])
def test_mitm_casos_a_mano(nums, t, esperado):
    assert suma_subconjuntos_mitm(nums, t) is esperado


def test_mitm_cuesta_raiz_de_la_fuerza_bruta():
    costos = {}
    for n in range(2, 23, 2):
        nums = list(range(1, n + 1))
        c = Contador()
        assert not suma_subconjuntos_mitm(nums, sum(nums) + 1, c)
        costos[n] = c.total
        assert c.total <= 12 * 2 ** (n // 2) * (n + 1)                
    for n in range(8, 21, 2):
        assert 1.8 < costos[n + 2] / costos[n] < 2.8                   
    ventaja = {n: 2 ** n / costos[n] for n in costos}                   
    assert ventaja[8] < 2                                               
    assert all(ventaja[n + 2] > ventaja[n] for n in range(10, 21, 2))   
    assert ventaja[16] > 10 and ventaja[20] > 30
    fuerza = Contador()
    suma_subconjuntos_fuerza_bruta(list(range(1, 17)), sum(range(1, 17)) + 1, fuerza)
    assert fuerza.total == 2 ** 16


def test_mitm_sin_vacio_pierde_las_soluciones_de_una_sola_mitad():
    assert suma_subconjuntos_mitm([5, 7, 100, 200], 5) and not mitm_sin_subconjunto_vacio([5, 7, 100, 200], 5)
    assert suma_subconjuntos_mitm([5, 7], 0) and not mitm_sin_subconjunto_vacio([5, 7], 0)
    assert mitm_sin_subconjunto_vacio([5, 7, 100, 200], 105)


def test_mitm_sin_vacio_se_detecta_con_instancias_aleatorias():
    def gen(rng):
        nums = [rng.randint(1, 20) for _ in range(rng.randint(1, 8))]
        return nums, rng.randint(0, sum(nums))
    d = tasa_de_deteccion(gen, lambda e: suma_subconjuntos_mitm(*e), lambda e: mitm_sin_subconjunto_vacio(*e), 300, 0)
    assert d.detectadas > 0
    nums, t = d.primer_contraejemplo
    assert suma_subconjuntos_fuerza_bruta(nums, t)                   


def _valida(w, t, m):
    return m is not None and len(m) == len(w) and all(v >= 0 for v in m) and sum(p * v for p, v in zip(w, m)) == t


def test_ussp_casos_a_mano():
    assert ussp_dp([3, 5], 7) is None and ussp_fuerza_bruta([3, 5], 7) is None
    assert ussp_dp([3, 5], 8) == (1, 1)
    assert ussp_dp([3], 9) == (3,)                                    
    assert not suma_subconjuntos_dp([3], 9)
    assert ussp_dp([4, 6], 0) == (0, 0)


def test_ussp_dp_y_fuerza_bruta_coinciden_y_sus_soluciones_son_validas():
    for k in (1, 2, 3):
        for w in combinations_with_replacement(range(1, 8), k):
            for t in range(0, 25):
                a, b = ussp_dp(w, t), ussp_fuerza_bruta(w, t)
                assert (a is None) == (b is None)
                if a is not None:
                    assert _valida(w, t, a) and _valida(w, t, b)


def test_ussp_costo_del_dp_es_k_por_t_mas_1():
    c = Contador()
    ussp_dp([3, 5, 7], 40, c)
    assert c.total == 3 * 41


@pytest.mark.parametrize("malo", [([0, 2], 3), ([-1], 3), ([1.5], 3), ([2], -1)])
def test_ussp_rechaza_entradas_invalidas(malo):
    with pytest.raises(ValueError):
        ussp_dp(*malo)
    with pytest.raises(ValueError):
        ussp_fuerza_bruta(*malo)


def test_la_no_acotada_contiene_a_la_01():
    rng = random.Random(3)
    hay_estricta = False
    for _ in range(300):
        w = [rng.randint(1, 9) for _ in range(rng.randint(1, 5))]
        t = rng.randint(1, 30)
        s01, sno = suma_subconjuntos_dp(w, t), ussp_dp(w, t) is not None
        assert (not s01) or sno
        hay_estricta |= sno and not s01
    assert hay_estricta