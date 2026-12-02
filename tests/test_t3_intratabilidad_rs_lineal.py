import math
import random
from fractions import Fraction
from itertools import product

import pytest
from simbolicalab.nucleo import Contador
from simbolicalab.rs import Gramatica, enumerar, evaluar, tamano
from simbolicalab.intratabilidad import (FuncionLineal, InstanciaRSLineal, a_expresion, ajustar_multiplicidades, decidir,
                                         desde_expresion, nombres_de_variables, perdida_cero)


def test_la_instancia_se_valida():
    with pytest.raises(ValueError):
        InstanciaRSLineal((), ())
    with pytest.raises(ValueError):
        InstanciaRSLineal(((1, 2),), (1, 2))
    with pytest.raises(ValueError):
        InstanciaRSLineal(((1, 2), (1,)), (1, 2))
    with pytest.raises(ValueError):
        InstanciaRSLineal(((1.5,),), (1,))
    with pytest.raises(ValueError):
        InstanciaRSLineal(((),), (1,))
    i = InstanciaRSLineal(((1, 2, 3),), (4,))
    assert (i.n, i.d) == (1, 3)


def test_la_funcion_se_evalua_y_se_valida():
    f = FuncionLineal((2, 1), Fraction(1, 2))
    assert f((3, 5)) == Fraction(23, 2)
    with pytest.raises(ValueError):
        FuncionLineal((-1,))
    with pytest.raises(ValueError):
        f((1,))


def test_perdida_cero_respeta_el_espacio_de_funciones():
    sin = InstanciaRSLineal(((3, 5),), (11,))
    con = InstanciaRSLineal(((3, 5), (0, 0)), (11, 0), con_constante=True)
    assert perdida_cero(FuncionLineal((2, 1)), sin) and perdida_cero(FuncionLineal((2, 1)), con)
    assert not perdida_cero(FuncionLineal((0, 0)), sin)                       
    assert not perdida_cero(FuncionLineal((0, 0), Fraction(11)), sin)         
    assert not perdida_cero(FuncionLineal((0, 0), Fraction(11)), con)         
    assert not perdida_cero(FuncionLineal((1, 1)), sin)


def test_el_verificador_cuesta_n_por_d():
    c = Contador()
    perdida_cero(FuncionLineal((1, 1, 1)), InstanciaRSLineal(((1, 2, 3), (0, 0, 0)), (6, 0), True), c)
    assert c.total == 2 * 3


def test_decidir_encuentra_la_solucion_con_menos_hojas():
    inst = InstanciaRSLineal(((3, 5),), (11,))
    r = decidir(inst, 10)
    assert r.respuesta and r.funcion.m == (2, 1) and r.funcion.hojas == 3
    assert perdida_cero(r.funcion, inst)
    assert not decidir(inst, 2).respuesta                                    
    assert not decidir(InstanciaRSLineal(((4, 6),), (7,)), 50).respuesta


def test_decidir_el_numero_de_candidatos_es_el_de_vectores_con_a_lo_sumo_L_hojas():
    inst = InstanciaRSLineal(((4, 6, 8),), (7,))                              
    for L in range(0, 7):
        r = decidir(inst, L)
        assert not r.respuesta and r.candidatos == math.comb(L + 3, 3) - 1    


def test_con_constante_la_funcion_vacia_de_variables_es_valida():
    inst = InstanciaRSLineal(((3,),), (7,), con_constante=True)
    r = decidir(inst, 0)
    assert r.respuesta and r.funcion.m == (0,) and r.funcion.c == 7        


def test_una_segunda_observacion_a_cero_fuerza_la_constante_en_cero():
    inst = InstanciaRSLineal(((3,), (0,)), (7, 0), con_constante=True)
    assert not decidir(inst, 40).respuesta                                
    inst = InstanciaRSLineal(((3,), (0,)), (9, 0), con_constante=True)
    assert decidir(inst, 40).funcion == FuncionLineal((3,), 0)


def test_ajustar_multiplicidades_con_constante_exige_el_mismo_c_en_todas_las_filas():
    inst = InstanciaRSLineal(((1, 0), (2, 0)), (5, 6), con_constante=True)
    assert ajustar_multiplicidades((1, 0), inst) == FuncionLineal((1, 0), 4)
    assert ajustar_multiplicidades((2, 0), inst) is None


def test_los_arboles_del_proyecto_y_los_vectores_de_multiplicidad_son_las_mismas_funciones():
    d, L = 2, 3
    vars_ = nombres_de_variables(d)
    g = Gramatica(variables=vars_, constants=(), unarios=(), binarios=("+",))
    alcanzados = set()
    for e in enumerar(g, 2 * L - 1):
        f = desde_expresion(e, vars_)
        assert tamano(e) == f.tamano_arbol() == 2 * f.hojas - 1
        assert evaluar(e, {"x1": 3, "x2": 5}) == f((3, 5))
        alcanzados.add(f.m)
    esperados = {m for m in product(range(L + 1), repeat=d) if 1 <= sum(m) <= L}
    assert alcanzados == esperados


def test_a_expresion_y_desde_expresion_son_inversas():
    rng = random.Random(0)
    for _ in range(50):
        m = tuple(rng.randint(0, 3) for _ in range(3))
        if sum(m) == 0:
            continue
        f = FuncionLineal(m)
        assert desde_expresion(a_expresion(f), nombres_de_variables(3)) == f
    with pytest.raises(ValueError):
        a_expresion(FuncionLineal((0, 0)))


def test_el_certificado_compacto_es_polinomial_pero_el_arbol_es_exponencial():
    for bits in (10, 20, 40, 80):
        f = FuncionLineal((2 ** bits,))
        assert f.bits_certificado() <= bits + 4
        assert f.tamano_arbol() == 2 ** (bits + 1) - 1


def test_el_arbol_vacio_no_interpola_una_etiqueta_cero_sin_constantes():
    sin = InstanciaRSLineal(((3,),), (0,))
    con = InstanciaRSLineal(((3,),), (0,), con_constante=True)
    assert not perdida_cero(FuncionLineal((0,)), sin) and perdida_cero(FuncionLineal((0,)), con)
    assert not decidir(sin, 5).respuesta and decidir(con, 5).respuesta