import random
from itertools import combinations_with_replacement

import pytest

from simbolicalab.nucleo import Contador, tasa_de_deteccion
from simbolicalab.intratabilidad import (FuncionLineal, codificar, decidir, decodificar, hojas_maximas, perdida_cero,
                                         reducir, resolver_ussp_con_rs, tamano_entrada_en_bits, ussp_dp, ussp_fuerza_bruta,
                                         suma_subconjuntos_fuerza_bruta)
from simbolicalab.intratabilidad.variantes_defectuosas import (decidir_cada_variable_una_vez, reducir_con_ancla_desplazada,
                                                              reducir_sin_segunda_observacion)


GRILLA = [(w, t) for k in (1, 2, 3) for w in combinations_with_replacement(range(1, 7), k) for t in range(1, 15)]


def rs(inst, w, t):
    return decidir(inst, hojas_maximas(w, t)).respuesta


def ussp(w, t):
    return ussp_dp(w, t) is not None


def test_teorema_1_una_observacion_con_x_igual_a_w_e_y_igual_a_t():
    i = reducir([3, 5, 7], 11)
    assert i.filas == ((3, 5, 7),) and i.ys == (11,) and not i.con_constante


def test_corolario_1_agrega_la_observacion_con_todo_en_cero():
    i = reducir([3, 5, 7], 11, con_constante=True)
    assert i.filas == ((3, 5, 7), (0, 0, 0)) and i.ys == (11, 0) and i.con_constante


@pytest.mark.parametrize("malo", [([], 3), ([0, 2], 3), ([2, -1], 3), ([2.0], 3), ([2], 0), ([2], -4)])
def test_la_reduccion_rechaza_entradas_fuera_de_ussp(malo):
    with pytest.raises(ValueError):
        reducir(*malo)


def test_la_reduccion_es_polinomial_el_tamano_de_salida_es_lineal_en_el_de_entrada():
    rng = random.Random(0)
    for _ in range(100):
        w = [rng.randint(1, 10 ** rng.randint(1, 30)) for _ in range(rng.randint(1, 20))]
        t = rng.randint(1, 10 ** 40)
        entrada = tamano_entrada_en_bits(w, t)
        for con in (False, True):
            i = reducir(w, t, con)
            salida = sum(max(1, v.bit_length()) for f in i.filas for v in f) + sum(max(1, y.bit_length()) for y in i.ys)
            assert salida <= 2 * entrada + 2 * len(w) + 2


def test_la_cota_de_hojas_es_correcta():
    for w, t in GRILLA:
        m = ussp_dp(w, t)
        if m is not None:
            assert sum(m) <= hojas_maximas(w, t)


@pytest.mark.parametrize("con_constante", [False, True])
def test_ussp_y_rs_dec_dan_la_misma_respuesta_en_toda_la_grilla(con_constante):
    si = no = 0
    for w, t in GRILLA:
        esperado = ussp_fuerza_bruta(w, t) is not None
        assert ussp(w, t) is esperado
        assert rs(reducir(w, t, con_constante), w, t) is esperado
        si, no = si + esperado, no + (not esperado)
    assert si > 100 and no > 100                       


def test_los_certificados_se_traducen_en_los_dos_sentidos():
    for w, t in GRILLA:
        for con in (False, True):
            inst = reducir(w, t, con)
            m = ussp_dp(w, t)
            if m is not None:
                assert perdida_cero(codificar(m), inst)                         
            r = decidir(inst, hojas_maximas(w, t))
            if r.respuesta:
                assert perdida_cero(r.funcion, inst)
                dec = decodificar(r.funcion, w, t)                         
                assert sum(p * v for p, v in zip(w, dec)) == t


def test_la_reduccion_no_depende_del_orden_de_los_pesos():
    rng = random.Random(5)
    for w, t in GRILLA[::7]:
        p = list(w)
        rng.shuffle(p)
        assert rs(reducir(p, t), p, t) == rs(reducir(w, t), w, t)


def test_resolver_ussp_con_rs_devuelve_una_solucion_valida_o_none():
    assert resolver_ussp_con_rs([3, 5], 11) == (2, 1)
    assert resolver_ussp_con_rs([4, 6], 7) is None
    assert resolver_ussp_con_rs([3, 5], 11, con_constante=True) == (2, 1)
    c = Contador()
    resolver_ussp_con_rs([3, 5, 7], 13, contador=c)
    assert c.total > 0


def test_decodificar_rechaza_lo_que_no_es_un_certificado():
    with pytest.raises(ValueError):
        decodificar(FuncionLineal((1, 1)), [3, 5], 11)                          
    with pytest.raises(ValueError):
        decodificar(FuncionLineal((2, 1), 1), [3, 5], 11)              



def _gen(rng):
    w = tuple(rng.randint(1, 8) for _ in range(rng.randint(1, 3)))
    return w, rng.randint(1, 20)


def test_sin_segunda_observacion_toda_instancia_sale_si():
    for w, t in GRILLA:
        assert rs(reducir_sin_segunda_observacion(w, t), w, t) is True


def test_sin_segunda_observacion_solo_se_delata_con_instancias_no():
    for w, t in GRILLA:
        correcto, roto = rs(reducir(w, t, True), w, t), rs(reducir_sin_segunda_observacion(w, t), w, t)
        assert (correcto != roto) == (not ussp(w, t))
    d = tasa_de_deteccion(_gen, lambda e: rs(reducir(*e, True), *e), lambda e: rs(reducir_sin_segunda_observacion(*e), *e), 300, 0)
    assert d.detectadas > 0 and not ussp(*d.primer_contraejemplo)
    def solo_si(rng):
        while True:
            e = _gen(rng)
            if ussp(*e):
                return e
    assert tasa_de_deteccion(solo_si, lambda e: rs(reducir(*e, True), *e), lambda e: rs(reducir_sin_segunda_observacion(*e), *e), 300, 0).detectadas == 0


def test_ancla_desplazada_pregunta_por_t_menos_uno_y_se_delata_en_ambos_sentidos():
    falsos_si = falsos_no = 0
    for w, t in GRILLA:
        roto = rs(reducir_con_ancla_desplazada(w, t), w, t)
        assert roto == (t == 1 or ussp(w, t - 1))                                
        if roto and not ussp(w, t):
            falsos_si += 1
        if not roto and ussp(w, t):
            falsos_no += 1
    assert falsos_si > 0 and falsos_no > 0


def test_tratar_las_variables_como_subconjunto_resuelve_la_01_y_no_la_no_acotada():
    perdidas = 0
    for w, t in GRILLA:
        for con in (False, True):
            una_vez = decidir_cada_variable_una_vez(reducir(w, t, con))
            assert una_vez == suma_subconjuntos_fuerza_bruta(list(w), t)         
            assert (not una_vez) or ussp(w, t)                            
            perdidas += ussp(w, t) and not una_vez
    assert perdidas > 0                                                       
    assert ussp([3], 6) and not decidir_cada_variable_una_vez(reducir([3], 6))