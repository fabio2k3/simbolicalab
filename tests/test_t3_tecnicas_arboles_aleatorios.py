import collections
import math
import random

import pytest

from simbolicalab.rs import Gramatica, enumerar, tamano
from simbolicalab.rs.espacio import contar_por_size
from simbolicalab.rs.invariantes import bien_formada
from simbolicalab.tecnicas.arboles_aleatorios import (cruzar, mutar_puntual, mutar_subarbol, muestrear_arbol, muestrear_hasta,
                                                       reemplazar, rutas, subarbol, tamanos_posibles, vecino)

G = Gramatica()
CHICA = Gramatica(variables=("x",), constants=(), unarios=("sqrt", "sin"), binarios=("+", "*"))
SOLO_BINARIA = Gramatica(variables=("x",), constants=(), unarios=(), binarios=("+",))


def chi2_aceptable(frecuencias, esperado):
    df = len(frecuencias) - 1
    chi2 = sum((f - esperado) ** 2 / esperado for f in frecuencias)
    return chi2 <= df + 6 * math.sqrt(2 * df)                                     



@pytest.mark.parametrize("g,s", [(G, 3), (CHICA, 4), (CHICA, 5)])
def test_el_muestreo_es_uniforme_entre_las_expresiones_que_enumera_enumerar(g, s):
    todos = [e for e in enumerar(g, s) if tamano(e) == s]
    assert len(todos) == contar_por_size(g, s)[s]
    rng, veces = random.Random(0), 400
    c = collections.Counter(muestrear_arbol(g, s, rng) for _ in range(veces * len(todos)))
    assert set(c) == set(todos)                                                   
    assert chi2_aceptable([c[e] for e in todos], veces)


def test_el_muestreo_da_el_tamano_pedido_y_pertenece_a_la_gramatica():
    rng = random.Random(1)
    for s in range(1, 10):
        for _ in range(100):
            e = muestrear_arbol(G, s, rng)
            assert tamano(e) == s and bien_formada(e, G)


def test_no_hay_expresiones_de_tamanos_imposibles():
    rng = random.Random(2)
    for s in (0, -1, 2, 4, 6):                                                     
        with pytest.raises(ValueError):
            muestrear_arbol(SOLO_BINARIA, s, rng)
    assert tamanos_posibles(SOLO_BINARIA, 8) == [1, 3, 5, 7]
    assert tamanos_posibles(G, 6) == [1, 2, 3, 4, 5, 6]
    with pytest.raises(ValueError):
        muestrear_hasta(Gramatica(variables=("x",), constants=(), unarios=(), binarios=("+",)), 0, rng)


def test_muestrear_hasta_recorre_todos_los_tamanos_posibles_y_ninguno_mas():
    rng = random.Random(3)
    vistos = {tamano(muestrear_hasta(SOLO_BINARIA, 8, rng)) for _ in range(400)}
    assert vistos == {1, 3, 5, 7}
    vistos = {tamano(muestrear_hasta(G, 6, rng)) for _ in range(600)}
    assert vistos == {1, 2, 3, 4, 5, 6}


def test_el_muestreo_es_reproducible_con_la_misma_semilla():
    a = [muestrear_hasta(G, 7, random.Random(5)) for _ in range(3)]
    assert a[0] == a[1] == a[2]
    r1, r2 = random.Random(9), random.Random(9)
    assert [muestrear_hasta(G, 7, r1) for _ in range(20)] == [muestrear_hasta(G, 7, r2) for _ in range(20)]



def test_rutas_subarbol_y_reemplazar_son_coherentes():
    rng = random.Random(4)
    for _ in range(200):
        e = muestrear_hasta(G, 8, rng)
        rs = rutas(e)
        assert len(rs) == tamano(e) and rs[0] == () and len(set(rs)) == len(rs)
        for r in rs:
            assert reemplazar(e, r, subarbol(e, r)) == e                 
        nuevo = muestrear_hasta(G, 3, rng)
        r = rng.choice(rs)
        assert tamano(reemplazar(e, r, nuevo)) == tamano(e) - tamano(subarbol(e, r)) + tamano(nuevo)
        assert subarbol(reemplazar(e, r, nuevo), r) == nuevo



def _nodos_distintos(a, b):
    from simbolicalab.rs.expresion import Op
    if isinstance(a, Op) and isinstance(b, Op) and len(a.hijos) == len(b.hijos):
        return (a.nombre != b.nombre) + sum(_nodos_distintos(x, y) for x, y in zip(a.hijos, b.hijos))
    return int(a != b)


def test_la_mutacion_puntual_cambia_a_lo_sumo_un_nodo_y_conserva_la_forma():
    rng = random.Random(5)
    for _ in range(500):
        e = muestrear_hasta(G, 7, rng)
        m = mutar_puntual(e, G, rng)
        assert bien_formada(m, G) and tamano(m) == tamano(e) and rutas(m) == rutas(e) and _nodos_distintos(e, m) <= 1


def test_la_mutacion_de_subarbol_respeta_el_tope_y_puede_cambiar_el_tamano():
    rng = random.Random(6)
    tamanos = set()
    for _ in range(1500):
        e = muestrear_hasta(G, 7, rng)
        m = mutar_subarbol(e, G, rng, 7, contar_por_size(G, 7))
        assert bien_formada(m, G) and 1 <= tamano(m) <= 7
        tamanos.add(tamano(m) - tamano(e))
    assert len(tamanos) > 3
    with pytest.raises(ValueError, match="el tope"):
        mutar_subarbol(muestrear_arbol(G, 6, rng), G, rng, 5, contar_por_size(G, 6))


def test_vecino_puntual_conserva_el_tamano_y_el_de_subarbol_no():
    rng, n = random.Random(7), contar_por_size(G, 7)
    e = muestrear_arbol(G, 5, rng)
    assert all(tamano(vecino(e, G, rng, 7, n, p_puntual=1.0)) == 5 for _ in range(200))
    assert len({tamano(vecino(e, G, rng, 7, n, p_puntual=0.0)) for _ in range(300)}) > 1


def test_el_cruce_respeta_el_tope_y_conserva_los_nodos():
    rng = random.Random(8)
    for _ in range(1000):
        a, b = muestrear_hasta(G, 7, rng), muestrear_hasta(G, 7, rng)
        hijos = cruzar(a, b, rng, 7)
        assert all(bien_formada(h, G) and tamano(h) <= 7 for h in hijos)
        if len(hijos) == 2:
            assert tamano(hijos[0]) + tamano(hijos[1]) == tamano(a) + tamano(b)      
    assert any(len(cruzar(muestrear_arbol(G, 7, rng), muestrear_arbol(G, 7, rng), rng, 7)) < 2 for _ in range(200))